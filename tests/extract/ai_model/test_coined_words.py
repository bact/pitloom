# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: the fact words Pitloom coins are the table of the user page
(``docs/ai-model-formats-fields.md``, "Words Pitloom writes"), each is
plain lower-case English (ruled 2026-12-09), and no module writing a
model's facts writes a coined field from a string literal instead of a
name from :mod:`pitloom.extract.ai_model.coined_words`.

What the scan sees, in the modules :func:`_readers` finds: a string literal
written to a coined field (a keyword argument, an assignment to a name or an
attribute, a method call on the field such as ``domain.append``, a
``properties["format_detail"]`` item), the string values of a dict literal
passed as ``properties=`` or ``hyperparameters=``, a module-level string
constant or tuple of the same module named in any of those, and a coined
word written as a literal anywhere (a table, a ``return``). What it does
not see: a value passed through a function's default argument, a
function-local variable, a class attribute (``self.K``), a ``**{...}``
spread, a module tuple mixing strings and numbers, a constant imported
from another module (other than the table's), an ``Enum`` value, a value
returned by a call, a table indexed at run time, a module outside the
scope. It is a guard against the shapes readers used, not a proof.

See also: test_onnx_type.py (the ONNX-ML table),
tests/test_provenance_builders_lint.py (the same kind of source scan).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from pitloom.extract.ai_model.coined_words import COINED_WORDS
from pitloom.extract.ai_model.onnx_type import ONNX_ML_TYPES
from tests._docs_scan import REPO_ROOT

_DOC = REPO_ROOT / "docs" / "ai-model-formats-fields.md"
_HEADING = "## Words Pitloom writes\n"
_ROW = re.compile(r"^\| `([^`]+)` \| ([^|]+) \|", re.MULTILINE)
_SRC = REPO_ROOT / "src"
_READERS = _SRC / "pitloom" / "extract" / "ai_model"
#: A ``pitloom.core`` module of a model's facts that a reader imports.
_CORE_MODEL = re.compile(r"pitloom\.core\.(?:ai_metadata|model_\w+)")

#: The page's words for each field of :data:`COINED_WORDS`.
_FIELD_WORDS = {
    "type_of_model": "type of model",
    "domain": "domain",
    "quantization": "hyperparameter `quantization`",
    "properties.format_detail": "property `format_detail`",
}

#: Names a coined value is written to: a keyword argument, a variable or an
#: attribute; the ``properties`` key; the keywords whose dict literal's
#: values are written; and the module constants whose value Pitloom writes
#: as a key of its own coining.
_FIELDS = frozenset({"type_of_model", "domain", "quantization", "inputs", "outputs"})
_MAP_KEYWORDS = frozenset({"properties", "hyperparameters"})
_PROPERTY_KEYS = frozenset({"format_detail"})
_KEY_CONSTANTS = frozenset({"PARAMETER_COUNT_KEY"})

#: Literals the modules write today that are neither in the table nor a
#: name from it: whether each is a coined word (into the table) or a name
#: that keeps its spelling is an owner question. The guard fails on a new
#: one and when one of these is gone, so the set cannot rot. An entry is
#: added only with an owner ruling or, for a format's own word in a coined
#: field (``domain=["ai.onnx.ml"]``), the format specification's term it
#: copies, cited in its comment line.
_KNOWN_OWNER_TO_RULE = frozenset(
    {
        # CRFsuite's output name: ``outputs`` in extract/ai_model/crfsuite.py.
        ("src/pitloom/extract/ai_model/crfsuite.py", "label_sequence"),
        # CRFsuite's output shape: ``outputs`` in extract/ai_model/crfsuite.py.
        ("src/pitloom/extract/ai_model/crfsuite.py", "sequence_length"),
        # fastText's output name: ``outputs`` in extract/ai_model/fasttext.py.
        ("src/pitloom/extract/ai_model/fasttext.py", "label_probabilities"),
        # The count's hyperparameter key: PARAMETER_COUNT_KEY, model_parameters.py.
        ("src/pitloom/core/model_parameters.py", "parameters"),
    }
)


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


def _field(node: ast.AST) -> bool:
    """Whether *node* names a coined field: ``domain`` or ``meta.domain``."""
    if isinstance(node, ast.Name):
        return node.id in _FIELDS
    return isinstance(node, ast.Attribute) and node.attr in _FIELDS


def _assigned(target: ast.AST) -> bool:
    """Whether an assignment to *target* writes a coined field or key."""
    if _field(target):
        return True
    if isinstance(target, ast.Name):
        return target.id in _KEY_CONSTANTS
    return (
        isinstance(target, ast.Subscript)
        and isinstance(target.slice, ast.Constant)
        and target.slice.value in _PROPERTY_KEYS
    )


def _targets(node: ast.AST) -> list[ast.AST]:
    """The values *node* writes to a coined field: a keyword argument, an
    assignment (to a name, an attribute or a ``properties[...]`` item), or
    a method call's arguments on the field (``domain.insert(0, ...)``,
    ``meta.domain.append(...)``)."""
    if isinstance(node, ast.keyword) and node.arg in _FIELDS:
        return [node.value]
    if (
        isinstance(node, ast.keyword)
        and node.arg in _MAP_KEYWORDS
        and isinstance(node.value, ast.Dict)
    ):
        return [node.value]
    if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(_assigned(target) for target in targets):
            return [node.value]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and _field(node.func.value)
    ):
        return list(node.args)
    return []


def _constants(tree: ast.Module) -> dict[str, list[str]]:
    """The module-level string constants and tuples or lists of strings of
    *tree*, by name: what a coined field may be written from."""
    found: dict[str, list[str]] = {}
    for node in tree.body:
        target: ast.expr | None = (
            node.target if isinstance(node, ast.AnnAssign) else None
        )
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        value = getattr(node, "value", None)
        if not isinstance(target, ast.Name) or value is None:
            continue
        items = value.elts if isinstance(value, (ast.Tuple, ast.List)) else [value]
        texts = [i.value for i in items if isinstance(i, ast.Constant)]
        if texts and all(isinstance(text, str) for text in texts):
            found[target.id] = [str(text) for text in texts]
    return found


def _written(value: ast.AST, constants: dict[str, list[str]]) -> list[str]:
    """The string literals *value* itself is made of (an element, a dict's
    value, a branch of ``a if c else b``, a module constant it names); a
    dict's keys name its parts, and the arguments of a call inside it
    (``getattr(enum, "name")``) are not values written."""
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    if isinstance(value, ast.Name):
        return constants.get(value.id, [])
    if isinstance(value, ast.Call):
        return []
    children: list[ast.AST] = list(
        value.values if isinstance(value, ast.Dict) else ast.iter_child_nodes(value)
    )
    return [text for child in children for text in _written(child, constants)]


def _literals(source: str) -> list[str]:
    """Each string literal written to a coined field in *source*, then each
    other literal that is a coined word wherever it stands (a table, a
    ``return``)."""
    tree = ast.parse(source)
    constants = _constants(tree)
    found = [
        text
        for node in ast.walk(tree)
        for value in _targets(node)
        for text in _written(value, constants)
    ]
    words = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value in COINED_WORDS
    ]
    return found + [word for word in words if word not in found]


def _builds_metadata(tree: ast.AST) -> bool:
    """Whether *tree* builds an ``AiModelMetadata``: a reader of a model."""
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "AiModelMetadata"
        for node in ast.walk(tree)
    )


def _imported(tree: ast.AST) -> list[str]:
    """The modules *tree* imports names from (``from <module> import``)."""
    return [
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    ]


def _module_file(module: str) -> Path:
    """The source file of the dotted *module* under ``src``."""
    return _SRC.joinpath(*module.split(".")).with_suffix(".py")


def _readers() -> list[Path]:
    """The modules that write a model's facts, read from the code: every
    module under ``extract/ai_model``; every other module that builds an
    ``AiModelMetadata`` (the Hub reader, the format-only reader) with the
    modules of its own package it imports (the Hub reader's field
    helpers); and the ``pitloom.core`` model modules any of those imports
    (the fields' keys, the parameter count)."""
    found = {p for p in _READERS.rglob("*.py") if p.name != "coined_words.py"}
    trees = {p: ast.parse(p.read_text(encoding="utf-8")) for p in _SRC.rglob("*.py")}
    for path, tree in trees.items():
        if path in found or not _builds_metadata(tree):
            continue
        package = ".".join(path.relative_to(_SRC).parts[:-1])
        found.add(path)
        found |= {
            _module_file(module)
            for module in _imported(tree)
            if module.rpartition(".")[0] == package
        }
    # A package import (``from pitloom.extract import x``) names no file.
    found &= trees.keys()
    for path in list(found):
        found |= {
            _module_file(module)
            for module in _imported(trees[path])
            if _CORE_MODEL.fullmatch(module)
        }
    return sorted(found)


def test_no_reader_writes_a_coined_field_from_a_literal() -> None:
    """Every literal found is one the owner is still to rule on: none new,
    none of those gone."""
    found = {
        (path.relative_to(REPO_ROOT).as_posix(), literal)
        for path in _readers()
        for literal in _literals(path.read_text(encoding="utf-8"))
    }
    assert sorted(found) == sorted(_KNOWN_OWNER_TO_RULE)


def test_the_scan_reaches_the_readers_outside_the_folder_and_the_core() -> None:
    """The scope is read from the code: it holds the readers outside
    ``extract/ai_model``, their own helpers and the core modules they use."""
    names = {path.relative_to(_SRC).as_posix() for path in _readers()}
    assert {
        "pitloom/extract/_format_only.py",
        "pitloom/extract/remote/huggingface.py",
        "pitloom/extract/remote/huggingface_field.py",
        "pitloom/extract/remote/_hub_base_models.py",
        "pitloom/core/ai_metadata.py",
        "pitloom/core/model_parameters.py",
        "pitloom/extract/ai_model/crfsuite.py",
    } <= names
    assert "pitloom/extract/ai_model/coined_words.py" not in names


@pytest.mark.parametrize(
    "source",
    [
        'meta = Meta(type_of_model="linear model")',
        'domain = ["natural language processing"]',
        'domain.insert(0, "text classification")',
        'properties["format_detail"] = "raw pickle"',
        'quantization: str = "product quantization"',
        'meta.type_of_model = ["linear model"]',
        'TABLE = {"x": "linear model"}',
        'outputs = [{"name": "label_sequence"}]',
        'def f():\n    return "linear model"',
        'meta.domain.append("text classification")',
        'PARAMETER_COUNT_KEY = "parameters"',
        'meta = Meta(properties={"format_detail": "bespoke thing"})',
        'meta = Meta(hyperparameters={"k": "bespoke thing"})',
        '_KIND = "label_sequence"\noutputs = [{"name": _KIND}]',
        '_TYPES = ("bespoke thing",)\nmeta = Meta(type_of_model=_TYPES)',
    ],
    ids=[
        "keyword",
        "variable",
        "method",
        "property",
        "annotated",
        "attribute",
        "dict-value",
        "outputs",
        "return",
        "attribute-method",
        "key-constant",
        "properties-dict",
        "hyperparameters-dict",
        "module-constant",
        "module-tuple",
    ],
)
def test_the_scan_finds_each_shape_of_literal(source: str) -> None:
    """The guard is not vacuous: each shape a reader used is caught, once;
    a dict's keys are not values written."""
    assert len(_literals(source)) == 1
