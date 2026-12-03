# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID's matches as the licence-detection tests write them: a row
per match, read by :func:`rows`.

See also: test_license_detection_ties.py and
test_license_detection_several.py (their users).
"""

from typing import cast

from licenseid import Detection

#: (id, score, same_text[, coverage[, variant_stated]]) as LicenseID gives
#: them, the fields read here; no coverage is a match with none measured (a
#: tag, a name); no variant_stated is none given.
Row = tuple[object, ...]

MPL: list[Row] = [
    ("MPL-2.0", 1.0, ["MPL-2.0-no-copyleft-exception"]),
    ("MPL-2.0-no-copyleft-exception", 1.0, ["MPL-2.0"]),
]
#: The one-line MPL 2.0 header, as LicenseID 0.10.1 ranks it: a fragment
#: of a text two ids share.
MPL_HEADER: list[Row] = [
    ("MPL-2.0", 1.0, ["MPL-2.0-no-copyleft-exception"], 0.0166),
    ("MPL-2.0-no-copyleft-exception", 1.0, ["MPL-2.0"], 0.0166),
]
#: The Apache 2.0 notice (cachecontrol's ``LICENSE.txt``): a fragment
#: ranked first alone, that licence only when the package states it.
NOTICE: list[Row] = [
    ("Apache-2.0", 1.0, None, 0.0571),
    ("FSL-1.1-ALv2", 0.9653, None, 0.1577),
]


def rows(written: list[Row]) -> list[Detection]:
    """*written* as LicenseID's :class:`licenseid.Detection` rows."""
    found = []
    for expression, score, same, *more in written:
        row = {
            "expression": expression,
            "score": score,
            "same_text": same,
            "coverage": more[0] if more else None,
        }
        if len(more) > 1:
            row["variant_stated"] = more[1]
        found.append(row)
    return cast("list[Detection]", found)
