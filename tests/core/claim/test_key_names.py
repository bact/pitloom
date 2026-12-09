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

from pitloom.assemble.spdx3._dep_claims import DEPENDENCY
from pitloom.assemble.spdx3._main_package_provenance import SBOM_FIELD_NAMES
from pitloom.assemble.spdx3._run_record_check import RUN_RECORD_KEYS, SCOPE_KEYS
from pitloom.core.claim import V2_STATEMENT_KEYS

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
}


def test_every_dependency_field_key_is_singular() -> None:
    """The field keys the dependency area writes (ruled 2026-12-09: each
    key singular in its own area's output change)."""
    written = {*SBOM_FIELD_NAMES.values(), DEPENDENCY, "author", "attribution_text"}
    assert written == {"author", "attribution_text", "dependency", "locked_dependency"}
    assert not {key for key in written if key.endswith("s")}
    assert set(SBOM_FIELD_NAMES) == {"authors", "dependencies", "locked_dependencies"}


def test_every_statement_key_is_singular() -> None:
    keys = set(V2_STATEMENT_KEYS) | RUN_RECORD_KEYS | SCOPE_KEYS
    assert keys <= set(_SINGULAR)
    assert not keys & set(_SINGULAR.values())
