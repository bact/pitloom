# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: how several licences combine is decided in one place, the
table of :mod:`pitloom.core.licence_list`.

- L1: no other module of ``src/pitloom`` writes the operator ``AND`` or
  ``OR`` between two parts of a string it builds: a constant that is the
  operator and its spaces, or an f-string or ``%`` format with the operator
  beside a value.
- L2: every module that records where a licence was read is listed here with
  the rows of the table that its fields have, or as one that reads a field
  of one value.

See also: tests/test_provenance_builders_lint.py (the same kind of scan).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from pitloom.core.licence_list import LIST_READINGS, READ

_SRC = Path(__file__).parent.parent / "src" / "pitloom"
_TABLE = "core/_licence_list_types.py"

_OPERATOR = re.compile(r"\s+(?:AND|OR)\s+")
#: The operator beside a value: at an end of a piece of an f-string, or next
#: to a ``%s``, ``%(name)s`` or ``{}`` field.
_AT_AN_END = re.compile(r"^\)?\s+(?:AND|OR)\s|\s(?:AND|OR)\s+\(?$")
_BESIDE_A_FIELD = re.compile(
    r"(?:%(?:\(\w+\))?s|\{\w*\})\)? (?:AND|OR) |"
    r" (?:AND|OR) \(?(?:%(?:\(\w+\))?s|\{\w*\})"
)

#: (file, function) -> why its operator joins no list of licences.
_ALLOWED = {
    ("extract/license_refs.py", "classifier_terms"): "splits, to read back",
}

#: Functions that record where a licence was read (L2).
_RECORDERS = frozenset(
    {
        "LicenceOrigin",
        "apply_dataset_licence",
        "dataset_licence",
        "file_origin",
        "pyproject_licence_entry",
        "read_license_text",
        "record_licence_claim",
    }
)
#: The module, relative to ``src/pitloom`` -> the rows its fields have.
_FIELDS_OF: dict[str, tuple[str, ...]] = {
    "assemble/spdx3/_deps_license_files.py": ("dependency-licence-files",),
    "assemble/spdx3/_document_files.py": ("spdx-license-identifier",),
    "assemble/spdx3/deps_pypi.py": ("core-metadata-license", "trove-classifiers"),
    "enrich/readme.py": ("huggingface-model-card",),
    "extract/_core_metadata_license.py": (
        "core-metadata-license-expression",
        "core-metadata-license",
        "trove-classifiers",
    ),
    "extract/_license_detect.py": ("licence-files", "citation-cff", "codemeta-json"),
    "extract/ai_model/_gguf_licence.py": ("gguf",),
    "extract/dataset/card.py": ("huggingface-dataset-card", "huggingface-license-name"),
    "extract/dataset/croissant.py": ("croissant",),
    "extract/project/_pyproject_fields.py": ("project-license",),
    "extract/project/_pyproject_license.py": ("project-license", "trove-classifiers"),
    "extract/project/_pyproject_parse.py": ("project-license",),
    "extract/project/_sdist_pyproject.py": ("project-license",),
    "extract/project/_setuptools_build.py": ("setuptools-license",),
    "extract/project/_setuptools_conflicts.py": ("setuptools-license",),
    "extract/project/_setuptools_options.py": ("setuptools-license",),
    "extract/project/hatchling.py": ("project-license", "trove-classifiers"),
    "extract/project/poetry.py": ("poetry-license",),
    "extract/remote/huggingface_dataset.py": (
        "huggingface-dataset-card",
        "huggingface-license-name",
    ),
    "extract/remote/huggingface_fetch.py": (
        "huggingface-model-card",
        "huggingface-licence-files",
    ),
}
#: The separator of one value, whichever its field.
_ANY_FIELD = "slash-in-one-value"
_ONE_TEXT = "a format whose licence key holds one text"
#: The module -> why no row is asked of it.
_NO_ROW = {
    "_loom_dataset_meta.py": "a caller's own word",
    "assemble/spdx3/ai.py": "writes what a reader recorded",
    "assemble/spdx3/dataset.py": "writes what a reader recorded",
    "assemble/spdx3/deps_originator.py": "the origin of a dependency's record",
    "extract/_license.py": "reads what a reader recorded",
    "extract/_license_entries.py": "the helpers that record a source",
    "extract/_license_root_read.py": "reads what a reader recorded",
    "extract/_license_text_match.py": "matches one text",
    "extract/project/_sdist_licence.py": "reads what a reader recorded",
    "extract/ai_model/_onnx_properties.py": _ONE_TEXT,
    "extract/ai_model/coreml.py": _ONE_TEXT,
    "extract/ai_model/formats/coreml.py": _ONE_TEXT,
    "extract/ai_model/pytorch_pt2.py": _ONE_TEXT,
    "extract/ai_model/safetensors.py": _ONE_TEXT,
    "extract/ai_model/tflite.py": _ONE_TEXT,
}


def _files() -> Iterator[tuple[str, ast.Module]]:
    for path in sorted(_SRC.rglob("*.py")):
        yield (
            path.relative_to(_SRC).as_posix(),
            ast.parse(path.read_text(encoding="utf-8")),
        )


def _joins(node: ast.AST) -> bool:
    """L1: whether *node* is a string that puts the operator beside a value."""
    if isinstance(node, ast.JoinedStr):
        return any(
            isinstance(part, ast.Constant) and _AT_AN_END.search(str(part.value))
            for part in node.values
        )
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        text = node.value
        return bool(_OPERATOR.fullmatch(text) or _BESIDE_A_FIELD.search(text))
    return False


def _found(tree: ast.AST, function: str = "") -> Iterator[tuple[str, int]]:
    """(function, line) of each string of *tree* that breaks L1."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from _found(node, node.name)
            continue
        if _joins(node):
            yield function, getattr(node, "lineno", 0)
        elif not isinstance(node, ast.JoinedStr):
            yield from _found(node, function)


def test_only_the_table_joins_licences() -> None:
    seen = {
        (file, function): line
        for file, tree in _files()
        if file != _TABLE
        for function, line in _found(tree)
    }
    assert {k: v for k, v in seen.items() if k not in _ALLOWED} == {}, (
        "read the list with pitloom.core.licence_list.read_list instead"
    )
    assert set(_ALLOWED) == set(seen)  # no stale entry


@pytest.mark.parametrize(
    ("code", "breaks"),
    [
        ('" OR ".join(names)', True),
        ('sep = "  AND "', True),
        ('first + " AND " + second', True),
        ('f"{first} OR {second}"', True),
        ('f"({first}) AND ({second})"', True),
        ('f"{first} AND "', True),
        ('"%s OR %s" % (a, b)', True),
        ('"%(a)s AND %(b)s"', True),
        ('"{} OR {}".format(a, b)', True),
        ('"MIT OR Apache-2.0"', False),
        ('f"{licence} is AND or OR"', False),
        ('"AND"', False),
    ],
)
def test_the_scan_finds_a_join(code: str, breaks: bool) -> None:
    assert bool(list(_found(ast.parse(code)))) is breaks


def _called(tree: ast.AST) -> set[str]:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            names.add(func.id if isinstance(func, ast.Name) else "")
            names.add(func.attr if isinstance(func, ast.Attribute) else "")
    return names


def _reads_a_licence(tree: ast.AST) -> bool:
    """Whether a function of *tree* records a licence's source, or asks a
    mapping for its ``license``."""
    asked = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "license"
        for node in ast.walk(tree)
    )
    return asked or bool(_RECORDERS & _called(tree))


def test_every_reader_of_a_licence_has_its_rows() -> None:
    """A new reader fails here until the table answers for its field."""
    readers = {file for file, tree in _files() if _reads_a_licence(tree)}
    assert readers == {*_FIELDS_OF, *_NO_ROW}
    named = {kind for kinds in _FIELDS_OF.values() for kind in kinds}
    named.add(_ANY_FIELD)
    read = {k for k, row in LIST_READINGS.items() if row.status == READ}
    assert named == read
