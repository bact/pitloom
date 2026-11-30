# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The grouping rule of :mod:`pitloom.extract._model_grouping` on its own:
which file of a directory is the primary, which unread files are its files,
and when nothing is grouped, whatever the order of the input.

See also: test_model_grouping_scan.py (the rule on real files) and
test_model_grouping_surfaces.py (every surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import logging

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_grouping import (
    PRIMARY_ORDER,
    Folder,
    Grouping,
    Member,
    group_serialisations,
    primary_rank,
)
from pitloom.extract._model_grouping_say import say_container_unlisted
from pitloom.logging_config import CODE_ATTR

_F = AiModelFormat


def _m(name: str, fmt: AiModelFormat, folder: str = "d") -> Member:
    return Member((name, f"{folder}/{name}"), (folder, f"{folder}/"), fmt)


def _named(grouping: Grouping) -> dict[str, tuple[str, ...]]:
    """*grouping*'s ``attached``, each file by its name."""
    return {
        primary[0]: tuple(key[0] for key in keys)
        for primary, keys in grouping.attached.items()
    }


def _configured(_folder: Folder) -> bool:
    return True


def _unconfigured(_folder: Folder) -> bool:
    return False


def _every_order(members: list[Member]) -> list[Grouping]:
    return [
        group_serialisations(order, _configured)
        for order in itertools.permutations(members)
    ]


def test_the_primary_order_is_the_fixed_formats_then_every_other_by_name() -> None:
    formats = [f for f in AiModelFormat if f is not _F.UNKNOWN]
    ranked = sorted(formats, key=primary_rank)
    assert (
        ranked[:4]
        == list(PRIMARY_ORDER)
        == [
            _F.SAFETENSORS,
            _F.GGUF,
            _F.ONNX,
            _F.PYTORCH,
        ]
    )
    rest = [str(f) for f in ranked[4:]]
    assert rest == sorted(rest)
    assert rest.index("coreml") < rest.index("flax") < rest.index("tflite")


@pytest.mark.parametrize(
    ("primary", "other"),
    [
        (_F.SAFETENSORS, _F.ONNX),
        (_F.SAFETENSORS, _F.PYTORCH),
        (_F.ONNX, _F.PYTORCH),
        (_F.PYTORCH, _F.KERAS),
        (_F.HDF5, _F.NUMPY),
    ],
    ids=str,
)
def test_unread_files_go_to_the_first_read_file_by_format_not_by_path(
    primary: AiModelFormat, other: AiModelFormat
) -> None:
    # the other read file sorts first by path: the format decides
    members = [_m("a.other", other), _m("z.primary", primary), _m("x.ot", _F.RUST_OT)]
    for grouping in _every_order(members):
        assert _named(grouping) == {"z.primary": ("x.ot",)}
        assert grouping.primary_of == {members[2].key: members[1].key}


def test_a_format_tie_is_broken_by_path_and_every_unread_file_goes_there() -> None:
    members = [
        _m("model-00002.safetensors", _F.SAFETENSORS),
        _m("model-00001.safetensors", _F.SAFETENSORS),
        # an unread format (TensorFlow Lite is read since choice U4)
        _m("openvino_model.xml", _F.OPENVINO),
        _m("flax_model.msgpack", _F.FLAX),
    ]
    for grouping in _every_order(members):
        assert _named(grouping) == {
            "model-00001.safetensors": ("flax_model.msgpack", "openvino_model.xml")
        }


def test_unread_files_alone_go_to_the_first_by_format_name() -> None:
    # the unread formats (TensorFlow Lite and Core ML are read since U4)
    members = [
        _m("rust_model.ot", _F.RUST_OT),
        _m("openvino_model.xml", _F.OPENVINO),
        _m("flax_model.msgpack", _F.FLAX),
    ]
    for grouping in _every_order(members):
        assert _named(grouping) == {
            "flax_model.msgpack": ("openvino_model.xml", "rust_model.ot")
        }
    # by format name, not by path: a Flax file whose path sorts last
    last = [*members[:2], _m("z/flax_model.msgpack", _F.FLAX)]
    for grouping in _every_order(last):
        assert _named(grouping) == {
            "z/flax_model.msgpack": ("openvino_model.xml", "rust_model.ot")
        }


def test_a_core_ml_file_is_read_and_the_primary_of_the_unread_ones() -> None:
    """Core ML, read since U4, may be the primary (choice U4: out of
    ``NON_ANCHOR_FORMATS``) and is no unread serialisation (B4: out of
    ``SERIALISATION_FORMATS``): the unread files go under it, whatever its
    path."""
    members = [
        _m("rust_model.ot", _F.RUST_OT),
        _m("openvino_model.xml", _F.OPENVINO),
        _m("flax_model.msgpack", _F.FLAX),
        _m("z.mlmodel", _F.COREML),
    ]
    for grouping in _every_order(members):
        assert _named(grouping) == {
            "z.mlmodel": ("flax_model.msgpack", "openvino_model.xml", "rust_model.ot")
        }


def test_a_gguf_file_describes_itself_and_is_no_primary_of_the_unread_ones() -> None:
    gguf = _m("a.gguf", _F.GGUF)
    flax = _m("flax_model.msgpack", _F.FLAX)
    onnx = _m("model.onnx", _F.ONNX)
    openvino = _m("openvino_model.xml", _F.OPENVINO)  # unread (U4: not TF Lite)
    assert _named(group_serialisations([gguf, onnx, flax], _configured)) == {
        "model.onnx": ("flax_model.msgpack",)
    }
    # beside a GGUF file only, a lone unread file is its own model...
    assert group_serialisations([gguf, flax], _configured) == Grouping()
    # ...and several group among themselves
    assert _named(group_serialisations([gguf, flax, openvino], _configured)) == {
        "flax_model.msgpack": ("openvino_model.xml",)
    }


@pytest.mark.parametrize(
    "members",
    [
        [_m("model.safetensors", _F.SAFETENSORS)],
        [_m("flax_model.msgpack", _F.FLAX)],
        [_m("model.safetensors", _F.SAFETENSORS), _m("model.onnx", _F.ONNX)],
        [_m("model.safetensors", _F.SAFETENSORS), _m("x.ot", _F.RUST_OT, "e")],
        [_m("flax_model.msgpack", _F.FLAX), _m("m.xml", _F.OPENVINO, "e")],
        [
            _m("model.safetensors", _F.SAFETENSORS),
            Member(("x.ot", "elsewhere/x.ot"), ("d", "elsewhere/"), _F.RUST_OT),
        ],
    ],
    ids=[
        "lone-read",
        "lone-unread",
        "read-only",
        "other-directory",
        "unread-other-directory",
        "same-distribution-directory-other-disk-directory",
    ],
)
def test_nothing_is_grouped_without_an_unread_file_to_list_in_one_directory(
    members: list[Member],
) -> None:
    assert group_serialisations(members, _configured) == Grouping()


def test_nothing_is_grouped_without_a_config_and_it_is_asked_only_when_needed() -> None:
    asked: list[Folder] = []

    def configured(folder: Folder) -> bool:
        asked.append(folder)
        return False

    read_only = [_m("model.safetensors", _F.SAFETENSORS), _m("m.onnx", _F.ONNX)]
    assert group_serialisations(read_only, configured) == Grouping()
    assert not asked  # nothing to list: no directory is looked at
    grouped = [_m("z.safetensors", _F.SAFETENSORS), _m("flax_model.msgpack", _F.FLAX)]
    assert group_serialisations(grouped, configured) == Grouping()
    assert asked == [("d", "d/")]  # the directory, once
    assert group_serialisations(grouped, _unconfigured) == Grouping()
    assert group_serialisations(grouped, _configured) != Grouping()  # not vacuous


@pytest.mark.parametrize("read", [True, False], ids=["beside-read", "unread-only"])
def test_two_files_of_one_format_are_never_serialisations_of_each_other(
    read: bool,
) -> None:
    """Two files of one unread format (a detector and a classifier, both
    OpenVINO IR; TensorFlow Lite, the case of the ruling, is read since
    choice U4) are two models, never one model's serialisations (ruling
    2026-11-29 after review): neither is grouped, under a read file or the
    other; a file of a format met once still is."""
    detector = _m("detector.xml", _F.OPENVINO)
    classifier = _m("classifier.xml", _F.OPENVINO)
    flax = _m("flax_model.msgpack", _F.FLAX)
    anchor = [_m("model.safetensors", _F.SAFETENSORS)] if read else []
    assert group_serialisations([*anchor, detector, classifier], _configured) == (
        Grouping()
    )
    expected = {"model.safetensors": ("flax_model.msgpack",)} if read else {}
    assert (
        _named(group_serialisations([*anchor, detector, classifier, flax], _configured))
        == expected
    )
    with_rust = [*anchor, detector, classifier, flax, _m("rust_model.ot", _F.RUST_OT)]
    primary = "model.safetensors" if read else "flax_model.msgpack"
    others = ("flax_model.msgpack", "rust_model.ot") if read else ("rust_model.ot",)
    assert _named(group_serialisations(with_rust, _configured)) == {primary: others}


@pytest.mark.parametrize(
    ("package", "self_describing", "said"),
    [
        (True, False, "is a Python package or project directory"),
        (True, True, "is a Python package or project directory"),
        (False, True, "a format that describes itself (GGUF)"),
        (False, False, "no Hugging Face config.json makes them one model"),
    ],
    ids=["package", "package-first", "self-describing", "not-grouped"],
)
def test_a_container_left_unlisted_says_why(
    package: bool,
    self_describing: bool,
    said: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_container_unlisted(
            "d/1", _F.ORBAX, package=package, self_describing=self_describing
        )
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "serialization-ambiguous/marker"
    assert record.getMessage().startswith("FILE=d/1: holds a ")
    assert said in record.getMessage()
