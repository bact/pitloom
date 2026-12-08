# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The technique registry of the claim model.

A technique names the operation Pitloom did to get a value, and belongs
to one method class (``method.md``, "Techniques"). The registry is open:
a new technique is a new entry here. It holds the registered techniques
of the design page, the provisional ``license-name`` (a licence named in
prose) and the four ``stand-in-`` stand-ins. Each entry keeps the old
provenance ``Method`` values it replaces in :attr:`Technique.was`.

Nothing Pitloom writes reads this module yet.

See also: :mod:`pitloom.core.claim._vocab` (the method classes and the
stand-in techniques) and :mod:`pitloom.core.claim._records`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from pitloom.core.claim._vocab import (
    DERIVED,
    MATCHED,
    PARSED,
    READ,
    STAND_IN_CREATED,
    STAND_IN_NAME,
    STAND_IN_ROOT,
    STAND_IN_VERSION,
    SYNTHESIZED,
    TECHNIQUE_LICENSE_NAME,
    TECHNIQUE_LICENSE_TEXT,
    MethodClass,
)

__all__ = [
    "TECHNIQUES",
    "TECHNIQUES_BY_NAME",
    "Technique",
    "technique_class",
    "technique_for_was",
    "techniques_of_class",
]


@dataclass(frozen=True, kw_only=True)
class Technique:
    """One registered technique: its *name* (kebab-case, a noun phrase),
    its *method_class*, what it does (*definition*) and the old
    ``Method`` values it replaces (*was*, possibly none)."""

    name: str
    method_class: MethodClass
    definition: str
    was: tuple[str, ...] = ()


def _t(name: str, method_class: MethodClass, definition: str, *was: str) -> Technique:
    return Technique(
        name=name, method_class=method_class, definition=definition, was=was
    )


#: Every technique, in the order of the design page.
TECHNIQUES: Final[tuple[Technique, ...]] = (
    _t(
        "file-directive",
        READ,
        "content of the file a file: directive names",
        "file_directive",
    ),
    _t(
        "assignment-scan",
        PARSED,
        "the string assigned to a named attribute, found in module source "
        "without running it",
        "attr_directive",
        "dynamic_extraction",
    ),
    _t(
        "list-split",
        PARSED,
        "one text split into several values",
        "comma_list",
        "parsed_author_list",
    ),
    _t(
        "copyright-lines",
        PARSED,
        "copyright-shaped lines of a licence file",
        "copyright_notice_lines",
    ),
    _t(
        "url-path",
        PARSED,
        "an identifier picked out of the path of a URL the source states",
        "hub_dataset_id",
    ),
    _t(
        TECHNIQUE_LICENSE_NAME,
        PARSED,
        "a licence named in prose, looked up to its id (provisional name)",
    ),
    _t(
        TECHNIQUE_LICENSE_TEXT,
        MATCHED,
        "a licence text matched to an SPDX id",
        "licenseid_detection",
    ),
    _t(
        "content-type",
        MATCHED,
        "file content matched to a media type",
        "magika_content_detection",
    ),
    _t("content-hash", DERIVED, "digest of the bytes read"),
    _t(
        "file-stat",
        DERIVED,
        "a size from the file system, content not read",
        "measured_stat",
    ),
    _t("byte-count", DERIVED, "size counted from the bytes read"),
    _t(
        "tensor-element-sum",
        DERIVED,
        "the sum, over every tensor the file lists, of the product of its shape",
        "tensor_element_sum",
    ),
    _t(
        "element-count",
        DERIVED,
        "count of array elements, archive members, layers or labels, as the "
        "part that holds them gives it",
        "array_length",
        "member_count",
        "one_weight_per_feature",
    ),
    _t(
        "packed-version",
        DERIVED,
        "integer decoded as a packed version",
        "semver_bit_packed",
    ),
    _t(
        "code-lookup",
        DERIVED,
        "a header code mapped to its documented meaning",
        "crfsuite_model_type",
    ),
    _t(
        "caller-frame",
        DERIVED,
        "the calling script found by stack inspection",
        "inspect_caller",
    ),
    _t(
        "file-name-stem",
        SYNTHESIZED,
        "a name made from the file name",
        "file_name_stem",
    ),
    _t(
        "file-extension",
        SYNTHESIZED,
        "content type looked up from the file name's extension",
        "extension_guess",
    ),
    _t(
        "format-implied",
        SYNTHESIZED,
        "a value the format implies and the file does not state",
        "derived_from_format",
    ),
    _t(
        "label-summary",
        SYNTHESIZED,
        "a description written from a label list",
        "generated_from_labels",
    ),
    _t(
        STAND_IN_ROOT,
        SYNTHESIZED,
        "a root package standing for an environment",
        "synthetic environment root",
    ),
    _t(STAND_IN_NAME, SYNTHESIZED, "the name unknown, where a name is required"),
    _t(
        STAND_IN_VERSION,
        SYNTHESIZED,
        "the version unknown, where a version is required",
    ),
    _t(
        STAND_IN_CREATED,
        SYNTHESIZED,
        "a creation time of 1970, where no time is given",
    ),
)

#: Each technique by name.
TECHNIQUES_BY_NAME: Final[Mapping[str, Technique]] = MappingProxyType(
    {t.name: t for t in TECHNIQUES}
)


def technique_class(name: str) -> MethodClass | None:
    """The method class of the registered technique *name*, or ``None``
    when it is not registered."""
    entry = TECHNIQUES_BY_NAME.get(name)
    return None if entry is None else entry.method_class


def techniques_of_class(method_class: str) -> tuple[Technique, ...]:
    """The techniques of *method_class*, in registry order (none for an
    unknown class)."""
    return tuple(t for t in TECHNIQUES if t.method_class == method_class)


def technique_for_was(old: str) -> Technique | None:
    """The technique that replaces the old ``Method`` value *old*, or
    ``None`` when no technique does (the value needs none, or is unknown)."""
    for entry in TECHNIQUES:
        if old in entry.was:
            return entry
    return None
