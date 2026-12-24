# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ML Program walk over functions and their blocks: a function or a
block specialization given more than once, the ``opset`` that picks the
block walked, and the walk's bounds and nesting.

See also: ``test_coreml_program.py`` (the constants of one block, as the
protobuf runtime reads them) and
:mod:`pitloom.extract.ai_model.formats.coreml_program`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model.formats.coreml import MlProgramCount
from tests.extract.ai_model.formats.coreml_ops import B16 as _B16
from tests.extract.ai_model.formats.coreml_ops import P as _P
from tests.extract.ai_model.formats.coreml_ops import W as _W
from tests.extract.ai_model.formats.coreml_ops import attr as _a
from tests.extract.ai_model.formats.coreml_ops import count as _count
from tests.extract.ai_model.formats.coreml_ops import operation as _op
from tests.extract.ai_model.formats.coreml_ops import outcome as _outcome
from tests.extract.ai_model.formats.coreml_ops import type_of as _t
from tests.fixtures.coreml_build import (
    const,
    entry,
    function,
    lfield,
    ml_program,
    nested,
    program,
    tensor_type,
    vfield,
)

_PLAIN = function({"CoreML5": _P})
_COMP = function({"CoreML5": _P + _op(_t("constexpr_x"))})


def _program(*parts: bytes) -> bytes:
    return lfield(502, vfield(1, 1) + b"".join(parts))


_PROGRAM_CASES = {
    "function-twice-compressed-then-plain": (
        _program(entry(2, "main", _COMP), entry(2, "main", _PLAIN)),
        8,
    ),
    "function-twice-plain-then-compressed": (
        _program(entry(2, "main", _PLAIN), entry(2, "main", _COMP)),
        "compressed",
    ),
    "function-then-same-name-empty": (
        _program(entry(2, "main", _PLAIN), entry(2, "main", None)),
        0,
    ),
    "compressed-function-replaced": (
        _program(
            entry(2, "main", _COMP), entry(2, "main", None), entry(2, "g", _PLAIN)
        ),
        8,
    ),
    "opset-after-blocks": (
        _program(
            entry(
                2,
                "main",
                entry(3, "CoreML7", _P + _op(_t("constexpr_x")))
                + entry(3, "CoreML5", _P)
                + lfield(2, "CoreML5"),
            ),
        ),
        8,
    ),
    "opset-twice": (
        _program(
            entry(
                2,
                "main",
                lfield(2, "CoreML7")
                + entry(3, "CoreML7", _P + _op(_t("constexpr_x")))
                + entry(3, "CoreML5", _P)
                + lfield(2, "CoreML5"),
            ),
        ),
        8,
    ),
    "no-opset-walks-every-block": (
        _program(
            entry(
                2,
                "main",
                entry(3, "a", _P) + entry(3, "b", const(tensor_type(3), blob=(_W, 9))),
            )
        ),
        11,
    ),
    "named-block-replaced-empty": (
        _program(
            entry(
                2,
                "main",
                lfield(2, "CoreML5")
                + entry(3, "CoreML5", _P + _op(_t("constexpr_x")))
                + entry(3, "CoreML5", None),
            ),
        ),
        0,
    ),
    "program-attribute-blob": (
        _program(entry(2, "main", _PLAIN), entry(4, "a", _B16)),
        "compressed",
    ),
    "function-attribute-blob": (
        _program(entry(2, "main", _PLAIN + entry(4, "a", _B16))),
        "compressed",
    ),
    "block-attribute-blob": (
        _program(entry(2, "main", function({"CoreML5": entry(4, "a", _B16) + _P}))),
        "compressed",
    ),
    "member-given-twice-merged": (
        _program(entry(2, "main", _COMP)) + _program(entry(2, "g", _PLAIN)),
        "compressed",
    ),
    "function-key-after-value": (
        _program(
            lfield(2, lfield(2, _COMP) + lfield(1, "main")), entry(2, "main", _PLAIN)
        ),
        8,
    ),
    "function-entry-wrong-wire-type": (
        _program(entry(2, "main", _PLAIN), lfield(2, lfield(1, "g") + vfield(2, 1))),
        8,
    ),
}


@pytest.mark.parametrize(
    ("data", "expected"), list(_PROGRAM_CASES.values()), ids=list(_PROGRAM_CASES)
)
def test_functions_and_blocks_count_as_the_runtime_reads_them(
    data: bytes, expected: int | str
) -> None:
    found = _count(data)
    assert _outcome(found) == expected


def _block(*parts: bytes) -> bytes:
    return _program(entry(2, "main", function({"CoreML5": b"".join(parts)})))


def _pair(*parts: bytes) -> bytes:
    return lfield(3, lfield(4, lfield(1, b"".join(parts))))


_PLAIN_VALUE = lfield(3, lfield(1, b""))
_STRAY_CASES = {
    "program": _program(lfield(9, b""), entry(2, "main", _PLAIN)),
    "program-attribute-no-value": _program(
        entry(2, "main", _PLAIN), entry(4, "a", None)
    ),
    "function": _program(entry(2, "main", lfield(1, b"") + _PLAIN)),
    "block": _block(lfield(1, b""), _P),
    "operation": _block(_P, _op(_t("add"), lfield(9, b""))),
    "attribute-no-value": _block(_P, _op(_t("add"), _a("x", None))),
    "input-no-value": _block(_P, _op(_t("add"), entry(2, "x", None))),
    "argument": _block(_P, _op(_t("add"), entry(2, "x", lfield(9, b"")))),
    "binding": _block(_P, _op(_t("add"), entry(2, "x", lfield(1, lfield(9, b""))))),
    "value-type-only": _block(_P, _op(_t("add"), _a("x", lfield(2, b"")))),
    "container": _block(
        _P, _op(_t("add"), _a("x", lfield(3, lfield(2, lfield(9, b"")))))
    ),
    "pair": _block(
        _P,
        _op(
            _t("add"),
            _a("x", _pair(lfield(9, b""), lfield(1, _PLAIN_VALUE), lfield(2, b""))),
        ),
    ),
    "blob-file": _block(
        _op(
            _t("const"),
            _a(
                "val",
                lfield(2, tensor_type(4, 2))
                + lfield(
                    5,
                    lfield(9, b"") + lfield(1, _W) + vfield(2, 128) + lfield(2, b"x"),
                ),
            ),
        )
    ),
}


@pytest.mark.parametrize("data", list(_STRAY_CASES.values()), ids=list(_STRAY_CASES))
def test_other_fields_and_absent_values_are_passed_over(data: bytes) -> None:
    """A field of another number or wire type, or a map entry with no
    value, at each level of the walk, neither stops nor changes it."""
    assert _outcome(_count(data)) == 8


@pytest.mark.parametrize(
    ("data", "limits", "bound"),
    [
        (ml_program(_P * 3), {"max_coreml_operations": 2}, "max_coreml_operations"),
        (
            program({str(i): _PLAIN for i in range(3)}),
            {"max_coreml_functions": 2},
            "max_coreml_functions",
        ),
        (
            ml_program(*(const(tensor_type(1), blob=(_W, i)) for i in range(3))),
            {"max_coreml_weights": 2},
            "max_coreml_weights",
        ),
        (
            program({"m" * 9: _PLAIN}),
            {"max_coreml_name_bytes": 8},
            "max_coreml_name_bytes",
        ),
        (
            ml_program(const(tensor_type(1, 1, 1), blob=(_W, 0))),
            {"max_coreml_shape_rank": 2},
            "max_coreml_shape_rank",
        ),
        (
            program({"main": function({"CoreML5": _P})}),
            {"max_coreml_total_string_bytes": 40},
            "max_coreml_total_string_bytes",
        ),
    ],
    ids=["operations", "functions", "weights", "name", "rank", "strings"],
)
def test_a_bound_reached_stops_the_walk_and_names_itself(
    data: bytes, limits: dict[str, int], bound: str
) -> None:
    assert _count(data, **limits) == MlProgramCount(unread=bound)


def _nest(levels: int) -> bytes:
    block = _P
    for _ in range(levels):
        block = nested("cond", block)
    return block


@pytest.mark.parametrize(("levels", "expected"), [(3, 8), (4, "max_coreml_nesting")])
def test_blocks_nest_to_their_bound(levels: int, expected: int | str) -> None:
    """The function's block is level 1; each operation's block one more."""
    assert _outcome(_count(ml_program(_nest(levels)), max_coreml_nesting=4)) == expected


@pytest.mark.parametrize(("levels", "expected"), [(3, None), (4, "max_coreml_nesting")])
def test_values_nest_to_their_bound(levels: int, expected: str | None) -> None:
    value = lfield(3, lfield(1, b""))
    for _ in range(levels):
        value = lfield(3, lfield(3, lfield(1, value)))
    found = _count(ml_program(_op(_t("add"), _a("x", value))), max_coreml_nesting=4)
    assert found.unread == expected
