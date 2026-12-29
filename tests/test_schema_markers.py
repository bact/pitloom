# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard: every provenance schema marker Pitloom writes is built on
:data:`pitloom.core.claim.SCHEMA_BASE`, and only the credential check, which
reads an earlier release's statements, holds the host of their markers.

It reads the source of ``src/pitloom``: every module- or class-level name
holding ``SCHEMA`` (or a class's ``schema_url``) whose value is a URL.

See also: tests/core/claim/test_vocab.py (the base itself),
tests/export/test_spdx3_credentials_statements.py (the credential scan reads
the markers under the base and an earlier release's).
"""

from __future__ import annotations

import ast
import importlib
from collections.abc import Iterator
from pathlib import Path

from pitloom.assemble.spdx3 import _provenance_comment
from pitloom.core.claim import SCHEMA_BASE
from pitloom.export._spdx3_credentials import _fields

_SRC = Path(__file__).parent.parent / "src"
_PACKAGE = _SRC / "pitloom"
#: The host of the markers of Pitloom 0.25.x and earlier.
_OLD_HOST = b"pitloom.dev/"
#: The one file that names it, and the name it holds there: read, never written.
_OLD_HOST_FILE = _PACKAGE / "export" / "_spdx3_credentials" / "_earlier.py"
_READ_ONLY = "pitloom.export._spdx3_credentials._earlier.EARLIER_SCHEMA_PREFIX"
#: The markers written today, by the name that holds each.
_WRITTEN = frozenset(
    {
        "pitloom.assemble.spdx3._provenance_encoders.PitloomEncoder.schema_url",
        "pitloom.assemble.spdx3.provenance.ARTIFACT_METADATA_SCHEMA_URL",
        "pitloom.assemble.spdx3.provenance.ENRICHMENT_SCHEMA_URL",
        "pitloom.assemble.spdx3.provenance.UNIFICATION_SCHEMA_URL",
        "pitloom.core.claim._fields.FIELDS_SCHEMA",
    }
)


def _sources() -> list[Path]:
    return sorted(
        p for p in _PACKAGE.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    )


def _is_marker_name(name: str, in_class: bool) -> bool:
    return "SCHEMA" in name or (in_class and name == "schema_url")


def _assigned(body: list[ast.stmt], in_class: bool) -> Iterator[str]:
    for node in body:
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and _is_marker_name(target.id, in_class):
                yield target.id


def _marker_values() -> dict[str, object]:
    """Every name holding ``SCHEMA`` in the source, dotted, with its value."""
    values: dict[str, object] = {}
    for path in _sources():
        if path.suffix != ".py":
            continue
        tree = ast.parse(path.read_bytes())
        parts = path.relative_to(_SRC).with_suffix("").parts
        module_name = ".".join(p for p in parts if p != "__init__")
        names: list[tuple[str | None, str]] = [
            (None, n) for n in _assigned(tree.body, in_class=False)
        ]
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                names += [(node.name, n) for n in _assigned(node.body, True)]
        if not names:
            continue
        module = importlib.import_module(module_name)
        for owner, name in names:
            holder = module if owner is None else getattr(module, owner)
            dotted = ".".join(x for x in (module_name, owner, name) if x)
            values[dotted] = getattr(holder, name)
    return values


def test_only_the_credential_check_holds_the_old_host() -> None:
    sources = _sources()
    assert len(sources) > 300  # the walk finds the tree
    holding = [str(p) for p in sources if _OLD_HOST in p.read_bytes()]
    assert holding == [str(_OLD_HOST_FILE)]
    assert _OLD_HOST_FILE.read_bytes().count(_OLD_HOST) == 1


def test_every_schema_marker_starts_with_the_base() -> None:
    urls = {
        name: value
        for name, value in _marker_values().items()
        if isinstance(value, str) and "://" in value and name != _READ_ONLY
    }
    assert _WRITTEN <= set(urls)  # the scan finds every marker written
    assert {n: u for n, u in urls.items() if not u.startswith(SCHEMA_BASE)} == {}


def test_every_marker_and_comment_line_is_of_version_1() -> None:
    """The first release under the base starts there (release gate RG-S5)."""
    urls = [
        value
        for name, value in _marker_values().items()
        if isinstance(value, str)
        and value.startswith(SCHEMA_BASE)
        and value != SCHEMA_BASE
    ]
    prefixes = [
        getattr(module, name)
        for module in (_provenance_comment, _fields)
        for name in ("CLAIM_COMMENT_PREFIX", "SOURCE_OUTCOME_COMMENT_PREFIX")
    ]
    assert len(urls) >= len(_WRITTEN)
    assert {value.rpartition("/")[2] for value in urls} == {"1"}
    assert {value.rpartition("/")[2] for value in prefixes} == {"1: "}
