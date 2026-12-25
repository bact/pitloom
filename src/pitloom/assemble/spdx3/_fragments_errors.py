# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The errors a merge of fragments fails with.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

from pitloom.messages import CodedValueError

__all__ = ["FragmentLicenseRangeError", "FragmentMergeError"]


class FragmentMergeError(CodedValueError):
    """A merge of fragments that must not succeed, a :class:`ValueError`
    carrying its code: a required fragment not merged, or none of ``loom
    merge``'s (``fragment-missing``), a merged graph left referentially
    broken (``reference-not-found``), or a reference to an element of the
    wrong type (``reference-type-invalid``)."""


class FragmentLicenseRangeError(FragmentMergeError):
    """A merged licence relationship has an end of the wrong type (the
    ``license-relationship-invalid`` message); a :class:`FragmentMergeError`,
    so a caller that catches one catches this too."""
