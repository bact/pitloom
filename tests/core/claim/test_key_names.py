# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A key of a provenance statement or a run record is singular, also when
it holds a list or a map (ruled 2026-12-09): each key the code accepts is
in this table, none in its plural form.

See also: working-docs/design/provenance-taxonomy/README.md (rule 3 of
"Rules for every vocabulary").
"""

from __future__ import annotations

from pitloom.assemble.spdx3._main_package_provenance import SBOM_FIELD_NAMES
from pitloom.assemble.spdx3._run_record_check import (
    ASKED_KEYS,
    RUN_RECORD_KEYS,
    SCOPE_KEYS,
)
from pitloom.core import model_keys
from pitloom.core.claim import FIELDS_STATEMENT_KEYS
from pitloom.core.dependency_claims import DEPENDENCY, PRIMARY_PURPOSE
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY
from pitloom.core.provenance import PROVENANCE_PROPERTY_FIELDS

#: Every key, with the plural form it must never take.
_SINGULAR: dict[str, str] = {
    "schema": "schemas",
    "kind": "kinds",
    "field": "fields",
    "legacy": "legacies",
    "source_outcome": "source_outcomes",
    "stand_in": "stand_ins",
    "setting": "settings",
    "default": "defaults",
    "scope": "scopes",
    "namespace": "namespaces",
    "element": "elements",
    # A past participle, not a noun: what was asked for, in one record.
    "asked": "askeds",
    "target": "targets",
    "version": "versions",
    "revision": "revisions",
}


def test_every_dependency_field_key_is_singular() -> None:
    """The field keys the dependency area writes (ruled 2026-12-09: each
    key singular in its own area's output change)."""
    written = {
        *SBOM_FIELD_NAMES.values(),
        DEPENDENCY,
        PRIMARY_PURPOSE,
        "author",
        "attribution_text",
    }
    assert written == {
        "author",
        "attribution_text",
        "dependency",
        "locked_dependency",
        "primary_purpose",
    }
    assert not {key for key in written if key.endswith("s")}
    assert set(SBOM_FIELD_NAMES) == {"authors", "dependencies", "locked_dependencies"}


def test_every_statement_key_is_singular() -> None:
    keys = set(FIELDS_STATEMENT_KEYS) | RUN_RECORD_KEYS | SCOPE_KEYS | ASKED_KEYS
    assert keys <= set(_SINGULAR)
    assert not keys & set(_SINGULAR.values())


def test_every_model_key_is_singular() -> None:
    """A field key an AI model reader writes, and each prefix of a key it
    writes, is singular; the merge's map of generated properties uses the
    same keys."""
    keys = {
        model_keys.DATASET_KEY: "datasets",
        model_keys.INPUT_KEY: "inputs",
        model_keys.OUTPUT_KEY: "outputs",
        model_keys.HYPERPARAMETER_PREFIX: "hyperparameters",
        model_keys.PROPERTY_PREFIX: "properties",
        ORIGINATORS_PROVENANCE_KEY: "originators",
    }
    assert set(keys) == {
        "dataset",
        "input",
        "output",
        "hyperparameter",
        "property",
        "author",
    }
    assert model_keys.property_key("layer_count") == "property.layer_count"
    assert PROVENANCE_PROPERTY_FIELDS["ai_informationAboutApplication"] == {
        model_keys.INPUT_KEY,
        model_keys.OUTPUT_KEY,
    }
