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

from pitloom.core.licence_list import LIST_READINGS

_SRC = Path(__file__).parent.parent / "src" / "pitloom"
_MODULES = ("pitloom.core.licence_list", "pitloom.core._licence_list_types")
_TABLE = ("core/licence_list", "core/_licence_list_")

#: The operator and nothing else, or at an end of a text to add to.
_OPERATOR = re.compile(
    r"\)?\s*(?:AND|OR)\s*\(?|.*\s(?:AND|OR)\s+|\s(?:AND|OR)\s.*", re.DOTALL
)
#: The same in lower case, which LicenseID reads too.
_LOWER = re.compile(r"\s+(?:and|or)\s+")
#: Where lower case is looked for; elsewhere it is prose.
_LICENCE_CODE = ("extract/", "assemble/")
_PROSE = "a message, no licence"
#: The operator beside a value: at an end of a piece of an f-string, or next
#: to a ``%s``, ``%(name)s`` or ``{}`` field.
_AT_AN_END = re.compile(r"^\)?\s+(?:AND|OR)\s|\s(?:AND|OR)\s+\(?$")
_BESIDE_A_FIELD = re.compile(
    r"(?:%(?:\(\w+\))?[rs]|\{[^{}]*\})\)? (?:AND|OR) |"
    r" (?:AND|OR) \(?(?:%(?:\(\w+\))?[rs]|\{[^{}]*\})"
)

#: (file, function) -> why its operator joins no list of licences.
_ALLOWED = {
    ("assemble/spdx3/_dep_name.py", "_gate_marker"): "conditions of a marker",
    ("extract/_license_named_in_text.py", "_words_of"): "the words of a text",
    ("extract/_license_resolve.py", "_ambiguous"): "one id or its successor",
    ("extract/project/_poetry_requirements.py", "_is_too_wide"): "parts of a marker",
    ("extract/project/setup_cfg_interpolation.py", "say_overlong"): _PROSE,
    ("extract/remote/_git_folder.py", "folders_text"): _PROSE,
    ("extract/remote/git_target.py", "_refuse_no_project"): _PROSE,
    ("extract/remote/_pypi_pick.py", "_names"): _PROSE,
    ("extract/remote/pypi.py", "fetch_pypi_file"): _PROSE,
}

#: A key that holds a licence.
_KEY = re.compile(r"licen[cs]es?([-_](expression|name))?", re.IGNORECASE)
#: Calls that ask an object or a mapping for a key.
_ASKERS = ("get", "getattr", "pop", "find", "findall")
#: Functions that record where a licence was read (L2).
_RECORDERS = frozenset(
    {
        "LicenceOrigin",
        "LicenseCandidate",
        "StatedLicence",
        "apply_dataset_licence",
        "dataset_licence",
        "file_origin",
        "pyproject_licence_entry",
        "read_license_text",
        "stated_licence_entry",
        "stated_licences",
    }
)
_DATASET_CARD = ("huggingface-dataset-card", "huggingface-dataset-license-name")
_SETUPTOOLS = ("setuptools-license", "trove-classifiers")
#: The module, relative to ``src/pitloom`` -> the rows its fields have.
_FIELDS_OF: dict[str, tuple[str, ...]] = {
    "extract/_license_root.py": ("licence-files", "trove-classifiers"),
    "extract/_file_headers.py": ("spdx-license-identifier",),
    "extract/_license_resolve.py": ("slash-in-one-value",),
    "extract/dataset/licence.py": ("huggingface-dataset-license-name",),
    "assemble/spdx3/_deps_license_files.py": ("dependency-licence-files",),
    "assemble/spdx3/deps_pypi.py": ("core-metadata-license", "trove-classifiers"),
    "extract/card_licence.py": (
        "huggingface-model-card",
        "huggingface-model-license-name",
    ),
    "extract/_core_metadata_license.py": (
        "core-metadata-license-expression",
        "core-metadata-license",
        "trove-classifiers",
    ),
    "extract/_license_detect.py": ("licence-files", "citation-cff", "codemeta-json"),
    "extract/ai_model/_gguf_licence.py": ("gguf",),
    "extract/ai_model/_onnx_properties.py": ("onnx",),
    "extract/ai_model/coreml.py": ("coreml",),
    "extract/ai_model/formats/coreml.py": ("coreml",),
    "extract/ai_model/pytorch_pt2.py": ("pytorch-pt2",),
    "extract/ai_model/safetensors.py": ("safetensors", "safetensors-modelspec"),
    "extract/ai_model/tflite.py": ("tflite",),
    "extract/dataset/card.py": _DATASET_CARD,
    "extract/dataset/croissant.py": ("croissant",),
    "extract/project/_pyproject_fields.py": ("project-license",),
    "extract/project/_pyproject_license.py": ("project-license", "trove-classifiers"),
    "extract/project/_pyproject_parse.py": ("project-license",),
    "extract/project/_sdist_pyproject.py": ("project-license",),
    "extract/project/_setuptools_build.py": _SETUPTOOLS,
    "extract/project/_setuptools_conflicts.py": _SETUPTOOLS,
    "extract/project/_setuptools_options.py": _SETUPTOOLS,
    "extract/project/setuptools_py.py": _SETUPTOOLS,
    "extract/project/hatchling.py": ("project-license", "trove-classifiers"),
    "extract/project/poetry.py": ("poetry-license",),
    "extract/remote/huggingface_dataset.py": _DATASET_CARD,
}
#: The module -> why no row is asked of it.
_NO_ROW = {
    "assemble/spdx3/_model_licences.py": "compares what a reader recorded",
    "assemble/spdx3/_dataset_conflicts.py": "writes what a reader recorded",
    "enrich/_readme_licence.py": "adds what extract/card_licence.py reads",
    "core/_config_parse_scan.py": "reads the setting of a variant, no licence",
    "core/dataset_merge.py": "merges what a reader recorded",
    "core/directive_files.py": "only the size of the file it names",
    "core/placeholder_merge.py": "merges what a reader recorded",
    "core/stated_licence.py": "the record a reader makes",
    "_loom_dataset_meta.py": "a caller's own word",
    "assemble/spdx3/_license_package_claims.py": "writes what a reader recorded",
    "assemble/spdx3/deps_originator.py": "the origin of a dependency's record",
    "extract/_license.py": "reads what a reader recorded",
    "extract/_license_entries.py": "the helpers that record a source",
    "extract/_license_outcomes.py": "the record of a file not read",
    "extract/_license_root_read.py": "reads what a reader recorded",
    "extract/_license_text_match.py": "matches one text",
    "extract/project/_sdist_licence.py": "reads what a reader recorded",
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
    if isinstance(node, ast.Attribute):
        return (
            node.attr in ("AND", "OR")
            and getattr(node.value, "id", "") == "licence_list"
        )
    if isinstance(node, ast.ImportFrom):  # a name for the operator
        names = {n.name for n in node.names}
        return node.module in _MODULES and not names.isdisjoint(("AND", "OR"))
    return False


def _joins_in_words(tree: ast.AST) -> Iterator[tuple[str, int]]:
    """(function, line) of each `` and ``/`` or `` alone in a string."""
    found: dict[int, str] = {}
    scopes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for scope in (tree, *scopes):  # the innermost is the last to name a string
        for node in ast.walk(scope):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if _LOWER.fullmatch(node.value):
                    found[node.lineno] = getattr(scope, "name", "")
    yield from ((function, line) for line, function in found.items())


def _found(tree: ast.AST, function: str = "") -> Iterator[tuple[str, int]]:
    """(function, line) of each string of *tree* that breaks L1."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from _found(node, node.name)
            continue
        if _joins(node):
            yield function, getattr(node, "lineno", 0)
        if isinstance(node, ast.JoinedStr):  # its values, not its own text
            for value in node.values:
                if isinstance(value, ast.FormattedValue):
                    yield from _found(value, function)
        else:
            yield from _found(node, function)


def test_only_the_table_joins_licences() -> None:
    seen = {
        (file, function): line
        for file, tree in _files()
        if not file.startswith(_TABLE)
        for function, line in (
            *_found(tree),
            *(_joins_in_words(tree) if file.startswith(_LICENCE_CODE) else ()),
        )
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
        ("""f"({' OR '.join(names)})\"""", True),
        ('"MIT OR " + second', True),
        ('"{a.id} OR {b.id}".format(a=a, b=b)', True),
        ('"%r OR %r" % (a, b)', True),
        ("from pitloom.core.licence_list import AND", True),
        ('") OR (".join(names)', True),
        ('" ".join([first, "OR", second])', True),
        ('first + " OR MIT"', True),
        ("licence_list.OR.join(names)", True),
        ('"MIT OR Apache-2.0"', False),
        ('f"{licence} is AND or OR"', False),
    ],
)
def test_the_scan_finds_a_join(code: str, breaks: bool) -> None:
    assert bool(list(_found(ast.parse(code)))) is breaks


def _is_licence_key(node: ast.AST | None) -> bool:
    """A licence's key, or a constant named after one (``LICENSE_FIELD``)."""
    if isinstance(node, (ast.Name, ast.Attribute)):
        name = _name_of(node)
        return name.isupper() and "LICENSE" in name
    return isinstance(node, ast.Constant) and bool(_KEY.fullmatch(str(node.value)))


def _name_of(node: ast.expr) -> str:
    return str(getattr(node, "attr", getattr(node, "id", "")))


def _asks_for_a_licence(node: ast.AST) -> bool:
    if isinstance(node, ast.Call):
        name = _name_of(node.func)
        asks = name in _ASKERS or name.lstrip("_").startswith(("get_", "record"))
        return name in _RECORDERS or (asks and any(map(_is_licence_key, node.args)))
    if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
        return _is_licence_key(node.slice) and "prov" not in _name_of(node.value)
    return False


def _reads_a_licence(tree: ast.AST) -> bool:
    """Whether a function of *tree* records a licence's source, or asks a
    mapping for its ``license``."""
    return any(map(_asks_for_a_licence, ast.walk(tree)))


@pytest.mark.parametrize(
    ("code", "reads"),
    [
        ('data.get("license")', True),
        ('data["licenses"]', True),
        ('headers.get_all("License-Expression")', True),
        ('element.find("licenses")', True),
        ("card.get(LICENSE_FIELD)", True),
        ('getattr(found, "license")', True),
        ('data.pop("licence", None)', True),
        ('get_first(data, "license")', True),
        ("LicenseCandidate(a, b, c)", True),
        ('provenance["license"]', False),
        ('data["license"] = x', False),
        ('data.get("name")', False),
    ],
)
def test_the_scan_finds_a_reader(code: str, reads: bool) -> None:
    assert _reads_a_licence(ast.parse(code)) is reads


def _module_of(reader: str) -> str:
    """The file, relative to ``src/pitloom``, a row's *reader* is in."""
    return reader.rpartition(".")[0].removeprefix("pitloom.").replace(".", "/") + ".py"


def test_every_reader_of_a_licence_has_its_rows() -> None:
    """A new reader fails here until the table answers for its field."""
    found = {file for file, tree in _files() if _reads_a_licence(tree)}
    assert found <= {*_FIELDS_OF, *_NO_ROW}
    named = {(_module_of(r.reader), k) for k, r in LIST_READINGS.items() if r.reader}
    assert set(_FIELDS_OF) | set(_NO_ROW) == found | {file for file, _ in named}
    listed = {(file, kind) for file, kinds in _FIELDS_OF.items() for kind in kinds}
    assert named <= listed
    assert {kind for _, kind in listed} == {kind for _, kind in named}
