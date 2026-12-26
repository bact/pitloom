# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The schema of the run record. Its keys are held to the code's own key
sets (:func:`scripts.claim_schemas.parts.same_keys`).

See also: :mod:`scripts.claim_schemas.records` (the other records and every
schema by its file).
"""

from __future__ import annotations

from typing import Final

from pitloom.assemble.spdx3.run_record_check import (
    ASKED_KEY,
    ASKED_KEYS,
    DEFAULT_FIELD_MAX,
    DEFAULT_FIELD_PATTERN,
    DEFAULT_FIELDS,
    DEFAULT_WORDS,
    RUN_RECORD_KEYS,
    SCOPE_KEYS,
    SETTING_VALUE_SHAPES,
    UNKNOWN_SETTING_MAX,
    UNKNOWN_SETTING_PATTERN,
)
from pitloom.core import claim as cm
from pitloom.core.run_settings import (
    APPLIES_TO_WORDS,
    RUN_RECORD_ID_PATTERN,
    RUN_RECORD_TEXT_MAX,
    RUN_SETTING_NAMES,
)
from scripts.claim_schemas.claim import claim_schema
from scripts.claim_schemas.parts import (
    WORD,
    Schema,
    closed,
    default_of,
    same_keys,
    spelt,
    word,
)

__all__ = ["run_record"]


def run_record() -> Schema:
    """The ``run/1`` statement."""
    one_id: Final[Schema] = {
        "type": "string",
        "minLength": 1,
        "maxLength": RUN_RECORD_TEXT_MAX,
        "pattern": f"^(?:{RUN_RECORD_ID_PATTERN})$",
    }
    same_keys("run setting", SETTING_VALUE_SHAPES, RUN_SETTING_NAMES)
    settings: Schema = {
        name: {
            "type": "string",
            "pattern": f"^(?:{SETTING_VALUE_SHAPES[name].pattern})$",
        }
        for name in RUN_SETTING_NAMES
    }
    defaults: Schema = {
        field: default_of(DEFAULT_WORDS[field], APPLIES_TO_WORDS)
        for field in sorted(DEFAULT_FIELDS)
    }
    scope: Schema = {"namespace": one_id, "element": {"type": "array", "items": one_id}}
    same_keys("run scope", scope, SCOPE_KEYS)
    one_text: Final[Schema] = {
        "type": "string",
        "minLength": 1,
        "maxLength": RUN_RECORD_TEXT_MAX,
    }
    asked: Schema = {"target": one_text, "version": one_text, "revision": one_text}
    same_keys("run asked", asked, ASKED_KEYS)
    properties: Schema = {
        "schema": {"const": cm.RUN_SCHEMA},
        "kind": {"const": cm.RUN_KIND},
        # Open: a new setting keeps the schema's version, and a merge
        # adopts a record that holds one it does not know.
        "setting": {
            "type": "object",
            "properties": settings,
            "propertyNames": {
                **spelt(UNKNOWN_SETTING_PATTERN),
                "maxLength": UNKNOWN_SETTING_MAX,
            },
            "additionalProperties": one_text,
        },
        "default": {  # open too: a reader leaves out an unknown field's
            "type": "object",
            "properties": defaults,
            "propertyNames": {
                **spelt(DEFAULT_FIELD_PATTERN),
                "maxLength": DEFAULT_FIELD_MAX,
            },
            "additionalProperties": {"type": "object"},
        },
        "scope": closed(scope, []),
        ASKED_KEY: closed(asked, ["target"]),
    }
    same_keys("run record", properties, RUN_RECORD_KEYS)
    required: Final = [key for key in properties if key != ASKED_KEY]
    applies_to: Final[Schema] = {
        "type": "array",
        "items": word(),
        "minItems": 1,
        "uniqueItems": True,
    }
    return {
        **closed(properties, required),
        "$defs": {
            "default": claim_schema(source=False, applies_to=applies_to),
            **WORD,
        },
    }
