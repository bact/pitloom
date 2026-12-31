# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which licences of an offer are compared with its texts.

See also: tests/assemble/test_license_small_gaps.py (real texts, on every route).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.extract._license_offer import changed_in_offer
from tests.extract.license_statement_rows import comparison, detector_of, row


@pytest.mark.parametrize("custom", ["LicenseRef-own", "DocumentRef-a:LicenseRef-own"])
def test_a_custom_licence_offered_has_no_text_to_compare(custom: str) -> None:
    offer = row(f"MIT OR ({custom} AND ISC)", similarity=None, texts=["MIT"])
    detector: Any = detector_of([offer])
    detector.compare.return_value = comparison([])
    given = (detector, [offer], "either of\n\nthe texts", "x")
    assert changed_in_offer(*given, lambda part: False) is None
    asked = {call.args[1] for call in detector.compare.call_args_list}
    assert asked == {"MIT", "ISC"}


def test_an_exception_offered_is_no_licence_to_compare() -> None:
    offer = row(
        "MIT OR GPL-2.0-only WITH Classpath-exception-2.0",
        similarity=None,
        texts=["MIT"],
    )
    detector: Any = detector_of([offer])
    detector.compare.return_value = comparison([])
    given = (detector, [offer], "either of\n\nthe texts", "x")
    assert changed_in_offer(*given, lambda part: False) is None
    asked = {call.args[1] for call in detector.compare.call_args_list}
    assert asked == {"MIT", "GPL-2.0-only"}
