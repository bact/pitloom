# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for shared extractor utilities."""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pitloom.extract._extract_utils import field_declared


# pylint: disable-next=too-few-public-methods
class _RaisesOSErrorOnContains:
    """A container whose ``__contains__`` raises OSError, mirroring a
    Hatchling ``core.config``-style property accessor that can fail the
    same way its other property accessors do."""

    def __contains__(self, key: object) -> bool:
        raise OSError("simulated backend failure")


def test_field_declared_true_for_present_key() -> None:
    assert field_declared({"keywords": []}, "keywords") is True


def test_field_declared_false_for_absent_key() -> None:
    assert field_declared({}, "keywords") is False


def test_field_declared_false_on_oserror() -> None:
    """An OSError from the container's own ``__contains__`` is treated as
    "not declared", not propagated -- the same defensive contract
    documented in the function's own docstring."""
    assert field_declared(_RaisesOSErrorOnContains(), "keywords") is False
