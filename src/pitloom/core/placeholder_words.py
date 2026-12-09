# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The words a source writes for "no value" of a field: the value strength
``placeholder`` (:data:`pitloom.core.claim.STRENGTH_PLACEHOLDER`), one
table by field type.

A placeholder is no claim: a reader takes it as not stated, so a real
value of another source stands and no conflict names it. The licence has
its own, wider classifier
(:func:`pitloom.extract._license_classify.is_weak_licence`).

See also: :mod:`pitloom.core.stand_in_values` (the values Pitloom itself
writes where no source gives one: no claim either, and not a source's
word).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal, TypeVar

if TYPE_CHECKING:
    from pitloom.core.project import ProjectMetadata

__all__ = [
    "PlaceholderField",
    "is_placeholder_word",
    "noted_version",
    "stated_version",
]

#: What setuptools writes for a field it has no value of, and reads back
#: as none (``setuptools._core_metadata``): exact, upper case.
_LEGACY_UNKNOWN: Final = "UNKNOWN"

#: The field types that have placeholder words here.
PlaceholderField = Literal["name", "author", "version"]

#: Field type -> its placeholder words, compared after stripping the
#: surrounding white space, letter case as written. A version's ``0.0.0``
#: (what setuptools writes for a missing version) is a valid version, so
#: no placeholder.
_PLACEHOLDER_WORDS: Final[dict[PlaceholderField, frozenset[str]]] = {
    "name": frozenset({_LEGACY_UNKNOWN}),
    "author": frozenset({_LEGACY_UNKNOWN}),
    "version": frozenset({_LEGACY_UNKNOWN}),
}


def is_placeholder_word(field: PlaceholderField, value: object) -> bool:
    """Whether *value*, as a source states the field type *field*, is one
    of its placeholder words."""
    return isinstance(value, str) and value.strip() in _PLACEHOLDER_WORDS[field]


#: A value as read: its type is not checked here.
_Read = TypeVar("_Read")


def stated_version(value: _Read) -> _Read | None:
    """*value*, a project's version as a source states it, unchanged;
    ``None`` for a placeholder word of a version (``UNKNOWN``): no claim,
    so a reader takes it as not stated, it gives way to another source's
    version and is never a conflict's candidate. ``0.0.0`` and ``unknown``
    are versions as stated. Alone it gives no version, with one ``INFO:``
    (ruled 2026-12-09, step 8 Q15 a and b: "A")."""
    return None if is_placeholder_word("version", value) else value


def noted_version(metadata: ProjectMetadata, value: _Read, file: str) -> _Read | None:
    """:func:`stated_version` of *value*, which *file* states as the
    version of *metadata*'s project, *file* added to
    :attr:`~pitloom.core.project.ProjectMetadata.version_placeholder_files`
    when it is the placeholder."""
    stated = stated_version(value)
    if stated is None and value is not None:
        metadata.version_placeholder_files += (file,)
    return stated
