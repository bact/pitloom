# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim schema generator, loaded for its tests as its command line
loads it, and its schemas.

See also: ``scripts/generate_claim_schemas.py`` and
``tests/scripts/_json_schema_subset.py`` (the validator).
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any, Final

from pitloom.assemble.spdx3._run_record import run_statement
from pitloom.assemble.spdx3.run_record_check import DEFAULT_WORDS
from pitloom.core import claim as cm
from pitloom.core.claim.class_problems import class_problems
from pitloom.core.run_settings import APPLIES_TO_WORDS, RunSettings
from tests.scripts._json_schema_subset import valid

__all__ = [
    "ARTIFACT_METADATA",
    "CONFLICT",
    "ENRICHMENT",
    "EVERY",
    "FIELDS",
    "LATER",
    "MISSPELT",
    "OUTCOME",
    "ROOT",
    "RUN",
    "SCRIPT",
    "UNIFICATION",
    "bad_default_class",
    "later_in_default",
]

ROOT: Final = Path(__file__).resolve().parents[2]
SCRIPT: Final = ROOT / "scripts" / "generate_claim_schemas.py"


def load() -> ModuleType:
    """The script, loaded by its path as a new module."""
    spec = importlib.util.spec_from_file_location("generate_claim_schemas", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen: Final = load()


def part(name: str) -> ModuleType:
    """The helper module *name* of the generator (it has put the
    repository root on the path)."""
    return importlib.import_module(f"scripts.claim_schemas.{name}")


_SCHEMAS: Final[dict[str, dict[str, Any]]] = part("records").schemas()
FIELDS: Final = "fields-2.schema.json"
RUN: Final = "run-1.schema.json"
CONFLICT: Final = "conflict-2.schema.json"
UNIFICATION: Final = "unification-2.schema.json"
ENRICHMENT: Final = "enrichment-2.schema.json"
ARTIFACT_METADATA: Final = "artifact-metadata-3.schema.json"
OUTCOME: Final = "source-outcome.schema.json"
#: Every schema.
EVERY: Final = (
    FIELDS,
    RUN,
    CONFLICT,
    UNIFICATION,
    ENRICHMENT,
    ARTIFACT_METADATA,
    OUTCOME,
)
#: A word no vocabulary has, as a later release may register it, and
#: texts that are no word of any.
LATER: Final = "word-of-later"
MISSPELT: Final = ("Not Kebab", "", "word-of-later\n", "word_of", "-word", "w--w")


def schema(name: str) -> dict[str, Any]:
    """The schema of the file *name*."""
    return _SCHEMAS[name]


def bad_default_class(statement: dict[str, Any]) -> bool:
    """Whether a default of the run record *statement* has a bad class."""
    return any(
        class_problems(cm.parse_claim_record(record, field="f").problems)
        for record in statement["default"].values()
    )


def later_in_default(statement: dict[str, Any]) -> bool:
    """Whether a default of the run record *statement* holds a word the
    checks refuse."""
    for name, record in statement["default"].items():
        claim = {k: v for k, v in record.items() if k != "applies_to"}
        parsed = cm.parse_claim_record(claim, field=name)
        problems = (*parsed.problems, *cm.default_problems(parsed.claim))
        if problems or not set(record["applies_to"]) <= set(APPLIES_TO_WORDS):
            return True
    return False


def applies_to_places(
    plain: dict[str, Any],
) -> Iterator[tuple[str, str, dict[str, Any], tuple[str | int, ...], tuple[str, ...]]]:
    """The places of a word of ``applies_to``: that of a default (the run
    record *plain*), then that of each field's default, with one of the
    field's own words in a record Pitloom writes."""
    path: tuple[str | int, ...] = ("default", "verified_using", "applies_to", 0)
    yield RUN, "default applies_to", plain, path, APPLIES_TO_WORDS
    for name, allowed in sorted(DEFAULT_WORDS.items()):
        statement = run_statement(RunSettings(output=None), scope={})
        statement["default"][name]["applies_to"] = [allowed[0]]
        path = ("default", name, "applies_to", 0)
        place = f"default {name} applies_to"
        yield RUN, place, statement, path, APPLIES_TO_WORDS


def meets(name: str, value: object, definition: str | None = None) -> bool:
    """Whether *value* meets the schema of the file *name*, or its
    ``$defs`` entry *definition*."""
    root = _SCHEMAS[name]
    return valid(root if definition is None else root["$defs"][definition], value, root)
