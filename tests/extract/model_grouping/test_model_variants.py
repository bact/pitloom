# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The variant rule of :mod:`pitloom.extract._model_variants` on its own:
which read model files of a directory are variants of its primary, and when
there is none, whatever the order of the input; and what each variant's
entry records.

See also: test_model_variants_scan.py (the rule on real files) and
tests/assemble/test_ai_variants.py (the ``hasVariant`` of every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract._model_grouping import Folder, Key, Member
from pitloom.extract._model_variants import (
    VARIANT_FIELD,
    record_variants,
    variant_sets,
)

_F = AiModelFormat


def _m(name: str, fmt: AiModelFormat, folder: str = "d") -> Member:
    return Member((f"{folder}/{name}", f"{folder}/{name}"), (folder, folder), fmt)


def _win(name: str, fmt: AiModelFormat) -> Member:
    """*name* in ``d`` as a Windows scan keys it: a POSIX distribution path,
    a physical path with backslashes."""
    return Member((f"d/{name}", f"p\\d\\{name}"), ("d", "p\\d"), fmt)


def _named(found: dict[Key, tuple[Key, ...]]) -> dict[str, tuple[str, ...]]:
    """*found*, each file by its distribution path."""
    return {k[0]: tuple(v[0] for v in vs) for k, vs in found.items()}


def _always(_: Folder) -> bool:
    return True


_PAIR = {"d/model.safetensors": ("d/model.onnx",)}


@pytest.mark.parametrize(
    ("members", "expected"),
    [
        pytest.param([_m("model.safetensors", _F.SAFETENSORS)], {}, id="one-file"),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("model.onnx", _F.ONNX)],
            _PAIR,
            id="pair",
        ),
        pytest.param(
            [
                _m("m.pt", _F.PYTORCH),
                _m("m.onnx", _F.ONNX),
                _m("m.safetensors", _F.SAFETENSORS),
                _m("m.keras", _F.KERAS),
            ],
            {"d/m.safetensors": ("d/m.keras", "d/m.onnx", "d/m.pt")},
            id="many-primary-by-format-not-path",
        ),
        pytest.param(
            [_m("m.onnx", _F.ONNX), _m("m.pt2", _F.PYTORCH_PT2), _m("m.h5", _F.HDF5)],
            {"d/m.onnx": ("d/m.h5", "d/m.pt2")},
            id="no-safetensors-onnx-first",
        ),
        pytest.param(
            [_m("a.onnx", _F.ONNX), _m("b.onnx", _F.ONNX)], {}, id="same-format"
        ),
        pytest.param(
            [
                _m("m.safetensors", _F.SAFETENSORS),
                _m("m.onnx", _F.ONNX),
                _m("b.onnx", _F.ONNX),
                _m("m.pt", _F.PYTORCH),
            ],
            {"d/m.safetensors": ("d/m.pt",)},
            id="only-the-format-met-once",
        ),
        pytest.param(
            [
                _m("m-1.safetensors", _F.SAFETENSORS),
                _m("m-2.safetensors", _F.SAFETENSORS),
                _m("m-1.onnx", _F.ONNX),
            ],
            {},
            id="primary-format-met-twice",
        ),
        pytest.param(
            [_m("q4.gguf", _F.GGUF), _m("q8.gguf", _F.GGUF), _m("f16.gguf", _F.GGUF)],
            {},
            id="gguf-quantisations",
        ),
        pytest.param(
            [_m("m.safetensors", _F.SAFETENSORS), _m("m.gguf", _F.GGUF)],
            {},
            id="gguf-describes-itself",
        ),
        pytest.param(
            [_m("m.safetensors", _F.SAFETENSORS), _m("flax_model.msgpack", _F.FLAX)],
            {},
            id="unread-is-grouped-not-a-variant",
        ),
        pytest.param(
            [_m("m.gguf", _F.GGUF), _m("m.onnx", _F.ONNX), _m("m.pt", _F.PYTORCH)],
            {"d/m.onnx": ("d/m.pt",)},
            id="gguf-is-never-the-primary",
        ),
        pytest.param(
            [
                _m("flax_model.msgpack", _F.FLAX),
                _m("m.h5", _F.HDF5),
                _m("m.keras", _F.KERAS),
            ],
            {"d/m.h5": ("d/m.keras",)},
            id="an-unread-file-is-never-the-primary",
        ),
        pytest.param(
            [
                _m("m.safetensors", _F.SAFETENSORS),
                _m("m.onnx", _F.ONNX),
                _m("m.npy", _F.NUMPY),
            ],
            {"d/m.safetensors": ("d/m.onnx",)},
            id="an-array-is-no-variant",
        ),
        pytest.param(
            [_m("m.ftz", _F.FASTTEXT), _m("m.h5", _F.HDF5)],
            {},
            id="primary-of-no-weight-format",
        ),
        pytest.param(
            [_m("m.safetensors", _F.SAFETENSORS), _m("m.onnx", _F.ONNX, "e")],
            {},
            id="different-folders",
        ),
        *(
            pytest.param(
                [_m("model.safetensors", _F.SAFETENSORS), _m(name, _F.PYTORCH)],
                {},
                id=f"trainer-state-{name}",
            )
            for name in ("optimizer.pt", "rng_state.pth", "scheduler.pt")
        ),
        pytest.param(
            [_m("foo.safetensors", _F.SAFETENSORS), _m("foo.onnx", _F.ONNX)],
            {"d/foo.safetensors": ("d/foo.onnx",)},
            id="same-stem-not-conventional",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("tf_model.h5", _F.HDF5)],
            {"d/model.safetensors": ("d/tf_model.h5",)},
            id="conventional-pair-different-stems",
        ),
        pytest.param(
            [_m("foo.safetensors", _F.SAFETENSORS), _m("tf_model.h5", _F.HDF5)],
            {},
            id="only-the-variant-conventional",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("model.tflite", _F.TFLITE)],
            {"d/model.safetensors": ("d/model.tflite",)},
            id="tflite-same-stem",
        ),
        pytest.param(
            [_m("tf_model.h5", _F.HDF5), _m("model.tflite", _F.TFLITE)],
            {"d/tf_model.h5": ("d/model.tflite",)},
            id="tflite-conventional-pair",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("detect.tflite", _F.TFLITE)],
            {},
            id="tflite-other-name",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("model.mlmodel", _F.COREML)],
            {"d/model.safetensors": ("d/model.mlmodel",)},
            id="coreml-same-stem",
        ),
        pytest.param(
            [_m("tf_model.h5", _F.HDF5), _m("model.mlmodel", _F.COREML)],
            {},
            id="coreml-no-conventional-name",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("foo.h5", _F.HDF5)],
            {},
            id="only-the-primary-conventional",
        ),
        pytest.param(
            [_m("Foo.safetensors", _F.SAFETENSORS), _m("foo.onnx", _F.ONNX)],
            {},
            id="stems-differ-in-case",
        ),
        pytest.param(
            [_m("model.safetensors", _F.SAFETENSORS), _m("Model.onnx", _F.ONNX)],
            {},
            id="conventional-name-differs-in-case",
        ),
        pytest.param(
            [
                _m("model.safetensors", _F.SAFETENSORS),
                _m("optimizer.pt", _F.PYTORCH),
                _m("model.onnx", _F.ONNX),
            ],
            _PAIR,
            id="a-name-that-is-no-evidence-is-left-out",
        ),
        pytest.param(
            [_win("model.safetensors", _F.SAFETENSORS), _win("model.onnx", _F.ONNX)],
            _PAIR,
            id="windows-physical-paths",
        ),
    ],
)
def test_the_variants_of_a_folder(
    members: list[Member], expected: dict[str, tuple[str, ...]]
) -> None:
    for order in itertools.permutations(members):
        assert _named(variant_sets(order, _always)) == expected


def test_no_model_config_is_no_set_and_it_is_asked_only_where_needed() -> None:
    asked: list[Folder] = []

    def configured(folder: Folder) -> bool:
        asked.append(folder)
        return False

    members = [
        _m("m.safetensors", _F.SAFETENSORS),
        _m("m.onnx", _F.ONNX),
        _m("a.onnx", _F.ONNX, "e"),
        _m("b.onnx", _F.ONNX, "e"),
    ]
    assert not variant_sets(members, configured)
    assert asked == [("d", "d")]  # not "e": nothing to record there


def _meta(key: Key) -> AiModelMetadata:
    meta = AiModelMetadata()
    meta.format_info.file_path_relative, meta.format_info.physical_path = key
    meta.format_info.file_name = key[0].rsplit("/", 1)[-1]
    return meta


_ST: Key = ("d/m.safetensors", "p/d/m.safetensors")
_OX: Key = ("d/m.onnx", "p/d/m.onnx")
_PT: Key = ("d/m.pt", "p/d/m.pt")
_CLAIM = (
    "Source: {} | Kind: artifact-name | Asserter: sbom-tool | Method: synthesized"
    " | Technique: same-folder-grouping | Basis: inferred"
)


@pytest.mark.parametrize(
    ("present", "expected"),
    [
        pytest.param((_ST, _OX, _PT), {_OX: _ST, _PT: _ST}, id="each-variant"),
        pytest.param((_ST, _PT), {_PT: _ST}, id="a-variant-gave-no-entry"),
        pytest.param((_OX, _PT), {}, id="the-primary-gave-no-entry"),
        pytest.param((_ST,), {}, id="no-variant-gave-an-entry"),
    ],
)
def test_each_variant_records_its_primary_and_one_claim(
    present: tuple[Key, ...], expected: dict[Key, Key]
) -> None:
    read = [(k, _meta(k)) for k in present]
    record_variants(read, {_ST: (_OX, _PT)})
    for key, meta in read:
        assert meta.variant_of == expected.get(key)
        claim = meta.provenance.get(VARIANT_FIELD)
        if key in expected:
            assert claim == _CLAIM.format(meta.format_info.file_name)
        else:  # the primary states nothing of its variants
            assert claim is None and not meta.provenance
