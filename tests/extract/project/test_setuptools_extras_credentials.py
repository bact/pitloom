# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""What a message shows of an ``extras_require`` key that holds a password:
setuptools splits a key at its ``:``, which an address has too.

See also: test_setuptools_py.py (``setup.py``) in this folder.
"""

from __future__ import annotations

import pytest

from pitloom.extract.project._setuptools_extras import split_extra_table


@pytest.mark.parametrize(
    ("key", "shown", "hidden"),
    [
        ("u:S3CRET@h:o/r", "Expected a marker variable", "S3CRET"),
        ("dev:u:S3CRET@h:o/r", "'dev:***'", "S3CRET"),
        ("u:S3CRET@h", "'u:***'", "S3CRET"),
        ("dev:nothing here", "nothing here", None),
    ],
    ids=["scp", "scp-after-an-extra", "no-path", "plain"],
)
def test_the_marker_error_quotes_no_password(
    key: str, shown: str, hidden: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """The entry is dropped with one line that masks the key and, when the
    key holds a password, does not quote the half after the ``:``."""
    unconditional, extras = split_extra_table({key: ["foo"]}, quiet=False)
    assert unconditional == [] and not any(extras.values())
    (record,) = caplog.records
    assert shown in record.getMessage()
    if hidden is not None:
        assert hidden not in record.getMessage()
