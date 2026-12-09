# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: the fact words Pitloom coins are the table of the user page
(``docs/ai-model-formats-fields.md``, "Words Pitloom writes"), each is
plain lower-case English (ruled 2026-12-09), and no model reader writes a
coined field from a string literal instead of a name from
:mod:`pitloom.extract.ai_model.coined_words`.

See also: test_onnx_type.py (the ONNX-ML table),
tests/test_provenance_builders_lint.py (the same kind of source scan).
"""

from __future__ import annotations

import ast
import re

import pytest

from pitloom.extract.ai_model.coined_words import COINED_WORDS
from pitloom.extract.ai_model.onnx_type import ONNX_ML_TYPES
from tests._docs_scan import REPO_ROOT

_DOC = REPO_ROOT / "docs" / "ai-model-formats-fields.md"
_HEADING = "## Words Pitloom writes\n"
_ROW = re.compile(r"^\| `([^`]+)` \| ([^|]+) \|", re.MULTILINE)
_READERS = REPO_ROOT / "src" / "pitloom" / "extract" / "ai_model"

#: The page's words for each field of :data:`COINED_WORDS`.
_FIELD_WORDS = {
    "type_of_model": "type of model",
    "domain": "domain",
    "quantization": "hyperparameter `quantization`",
    "properties.format_detail": "property `format_detail`",
}

#: Names a coined value is written to: a keyword argument or a variable,
#: and the ``properties`` key.
_FIELDS = frozenset({"type_of_model", "domain", "quantization"})
_PROPERTY_KEYS = frozenset({"format_detail"})


def test_the_page_lists_every_coined_word_once_with_its_field() -> None:
    text = _DOC.read_text(encoding="utf-8")
    start = text.index(_HEADING) + len(_HEADING)
    end = text.find("\n## ", start)
    rows = _ROW.findall(text[start : end if end != -1 else None])
    expected = [(word, _FIELD_WORDS[f]) for word, f in COINED_WORDS.items()]
    assert [(word, field.strip()) for word, field in rows] == expected


@pytest.mark.parametrize("word", list(COINED_WORDS))
def test_each_coined_word_is_plain_lower_case_english(word: str) -> None:
    """Lower-case ASCII words, one space between them: no kebab-case."""
    assert re.fullmatch(r"[a-z]+(?: [a-z]+)*", word)


def test_every_onnx_ml_word_is_a_coined_type() -> None:
    assert {COINED_WORDS[word] for word in ONNX_ML_TYPES.values()} == {"type_of_model"}


def _targets(node: ast.AST) -> list[ast.AST]:
    """The values *node* writes to a coined field: a keyword argument, an
    assignment, a ``properties[...]`` item, or a method call's arguments on
    the field's variable (``domain.insert(0, ...)``)."""
    if isinstance(node, ast.keyword) and node.arg in _FIELDS:
        return [node.value]
    if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and target.id in _FIELDS:
                return [node.value]
            if (
                isinstance(target, ast.Subscript)
                and isinstance(target.slice, ast.Constant)
                and target.slice.value in _PROPERTY_KEYS
            ):
                return [node.value]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id in _FIELDS
    ):
        return list(node.args)
    return []


def _written(value: ast.AST) -> list[str]:
    """The string literals *value* itself is made of (an element, a branch
    of ``a if c else b``); the arguments of a call inside it
    (``getattr(enum, "name")``) are not values written."""
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    if isinstance(value, ast.Call):
        return []
    return [text for child in ast.iter_child_nodes(value) for text in _written(child)]


def _literals(source: str) -> list[str]:
    """Each string literal written to a coined field in *source*."""
    return [
        text
        for node in ast.walk(ast.parse(source))
        for value in _targets(node)
        for text in _written(value)
    ]


def test_no_reader_writes_a_coined_field_from_a_literal() -> None:
    offenders = [
        f"{path.relative_to(REPO_ROOT).as_posix()}: {literal!r}"
        for path in sorted(_READERS.rglob("*.py"))
        if path.name != "coined_words.py"
        for literal in _literals(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


@pytest.mark.parametrize(
    "source",
    [
        'meta = Meta(type_of_model="linear model")',
        'domain = ["natural language processing"]',
        'domain.insert(0, "text classification")',
        'properties["format_detail"] = "raw pickle"',
        'quantization: str = "product quantization"',
    ],
    ids=["keyword", "variable", "method", "property", "annotated"],
)
def test_the_scan_finds_each_shape_of_literal(source: str) -> None:
    """The guard is not vacuous: each shape a reader used is caught."""
    assert len(_literals(source)) == 1
