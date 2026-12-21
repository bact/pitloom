# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Core ML input or output as a feature spec: a value the file leaves
out is left out of the spec.

See also: :mod:`pitloom.extract.ai_model._coreml_properties` and
``test_coreml.py`` (the adapter on built files).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.ai_model._coreml_properties import feature_spec
from pitloom.extract.ai_model.formats.coreml_features import CoremlFeature


@pytest.mark.parametrize(
    ("feature", "expected"),
    [
        (CoremlFeature(), {}),
        (CoremlFeature(short_description="d"), {"description": "d"}),
        (
            CoremlFeature(name="x", type_number=99),
            {"name": "x", "feature_type_field": 99},
        ),
        (
            CoremlFeature(type_name="int64Type", type_number=1),
            {"feature_type": "int64Type", "dtype": "int64"},
        ),
    ],
    ids=["nothing", "no-name", "undeclared-member", "declared-member"],
)
def test_a_feature_spec_holds_only_what_the_file_states(
    feature: CoremlFeature, expected: dict[str, object]
) -> None:
    assert feature_spec(feature) == expected
